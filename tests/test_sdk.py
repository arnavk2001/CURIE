"""
Unit tests for Fake Robot SDK.
Tests command execution, state transitions, validation, and reproducibility.
"""

import sys
import os
import pytest

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from robot.robot_sdk import Robot


class TestRobotInitialization:
    """Test robot initialization and default state."""

    def test_robot_initializes_with_default_state(self):
        """Robot should initialize with stopped state."""
        robot = Robot()
        state = robot.get_raw_state()
        
        assert state["speed"] == 0.0, "Speed should start at 0"
        assert state["heading"] == 0.0, "Heading should start at 0"
        assert state["state"] == 50.0, "State value should start at 50"

    def test_read_state_returns_all_fields(self):
        """read_state() should return state, speed, heading."""
        robot = Robot()
        state = robot.read_state()
        
        assert "state" in state
        assert "speed" in state
        assert "heading" in state
        assert isinstance(state["state"], float)
        assert isinstance(state["speed"], float)
        assert isinstance(state["heading"], float)

    def test_robot_string_representation(self):
        """Robot should have meaningful string representation."""
        robot = Robot()
        repr_str = repr(robot)
        
        assert "Robot" in repr_str
        assert "speed" in repr_str
        assert "heading" in repr_str


class TestForwardCommand:
    """Test forward() command execution."""

    def test_forward_sets_positive_speed(self):
        """forward() should set speed to positive value."""
        robot = Robot()
        robot.forward(speed=0.5)
        
        state = robot.get_raw_state()
        assert state["speed"] == 0.5

    def test_forward_rejects_speed_over_1(self):
        """forward() should reject speed > 1.0."""
        robot = Robot()
        
        with pytest.raises(ValueError):
            robot.forward(speed=1.5)  # Exceeds max

    def test_forward_with_default_speed(self):
        """forward() should use default speed 0.5."""
        robot = Robot()
        robot.forward()
        
        state = robot.get_raw_state()
        assert state["speed"] == 0.5

    def test_forward_rejects_negative_speed(self):
        """forward() should reject negative speed."""
        robot = Robot()
        
        with pytest.raises(ValueError):
            robot.forward(speed=-0.5)

    def test_forward_rejects_non_numeric_speed(self):
        """forward() should reject non-numeric speed."""
        robot = Robot()
        
        with pytest.raises(ValueError):
            robot.forward(speed="fast")  # type: ignore

    def test_forward_logs_command(self):
        """forward() should log the command."""
        robot = Robot()
        robot.forward(speed=0.5)
        
        history = robot.get_command_history()
        assert len(history) == 1
        assert history[0]["command"] == "forward"
        assert history[0]["params"]["speed"] == 0.5


class TestBackwardCommand:
    """Test backward() command execution."""

    def test_backward_sets_negative_speed(self):
        """backward() should set speed to negative value."""
        robot = Robot()
        robot.backward(speed=0.5)
        
        state = robot.get_raw_state()
        assert state["speed"] == -0.5

    def test_backward_rejects_speed_over_1(self):
        """backward() should reject speed > 1.0."""
        robot = Robot()
        
        with pytest.raises(ValueError):
            robot.backward(speed=1.5)  # Exceeds max

    def test_backward_with_default_speed(self):
        """backward() should use default speed 0.5."""
        robot = Robot()
        robot.backward()
        
        state = robot.get_raw_state()
        assert state["speed"] == -0.5

    def test_backward_rejects_negative_speed(self):
        """backward() should reject negative speed parameter."""
        robot = Robot()
        
        with pytest.raises(ValueError):
            robot.backward(speed=-0.5)


class TestLeftCommand:
    """Test left() command (rotate counterclockwise)."""

    def test_left_rotates_heading(self):
        """left() should decrease heading."""
        robot = Robot()
        robot.left(angle=45.0)
        
        state = robot.get_raw_state()
        assert state["heading"] == 315.0  # 0 - 45 = -45, normalized to 315

    def test_left_with_default_angle(self):
        """left() should use default angle 45."""
        robot = Robot()
        robot.left()
        
        state = robot.get_raw_state()
        assert state["heading"] == 315.0

    def test_left_wraps_around_360(self):
        """left() should wrap heading around 360."""
        robot = Robot()
        robot.left(angle=450.0)  # 450 = 360 + 90
        
        state = robot.get_raw_state()
        expected = (0 - 450) % 360
        assert state["heading"] == expected

    def test_left_rejects_negative_angle(self):
        """left() should reject negative angle."""
        robot = Robot()
        
        with pytest.raises(ValueError):
            robot.left(angle=-45.0)

    def test_left_logs_command(self):
        """left() should log the command."""
        robot = Robot()
        robot.left(angle=90.0)
        
        history = robot.get_command_history()
        assert history[0]["command"] == "left"
        assert history[0]["params"]["angle"] == 90.0


class TestRightCommand:
    """Test right() command (rotate clockwise)."""

    def test_right_rotates_heading(self):
        """right() should increase heading."""
        robot = Robot()
        robot.right(angle=45.0)
        
        state = robot.get_raw_state()
        assert state["heading"] == 45.0

    def test_right_with_default_angle(self):
        """right() should use default angle 45."""
        robot = Robot()
        robot.right()
        
        state = robot.get_raw_state()
        assert state["heading"] == 45.0

    def test_right_wraps_around_360(self):
        """right() should wrap heading around 360."""
        robot = Robot()
        robot.right(angle=450.0)  # More than 360
        
        state = robot.get_raw_state()
        expected = (0 + 450) % 360  # 90
        assert state["heading"] == expected

    def test_right_rejects_negative_angle(self):
        """right() should reject negative angle."""
        robot = Robot()
        
        with pytest.raises(ValueError):
            robot.right(angle=-45.0)


class TestStopCommand:
    """Test stop() command."""

    def test_stop_sets_speed_to_zero(self):
        """stop() should set speed to 0."""
        robot = Robot()
        robot.forward(speed=0.8)
        robot.stop()
        
        state = robot.get_raw_state()
        assert state["speed"] == 0.0

    def test_stop_after_backward(self):
        """stop() should work after backward command."""
        robot = Robot()
        robot.backward(speed=0.5)
        robot.stop()
        
        state = robot.get_raw_state()
        assert state["speed"] == 0.0

    def test_stop_logs_command(self):
        """stop() should log the command."""
        robot = Robot()
        robot.stop()
        
        history = robot.get_command_history()
        assert history[0]["command"] == "stop"


class TestStateTransitions:
    """Test complex state transitions with multiple commands."""

    def test_forward_then_left(self):
        """Robot should track both speed and heading."""
        robot = Robot()
        robot.forward(speed=0.5)
        robot.left(angle=90.0)
        
        state = robot.get_raw_state()
        assert state["speed"] == 0.5
        assert state["heading"] == 270.0  # 0 - 90 = -90, normalized to 270

    def test_multiple_rotations(self):
        """Multiple rotations should accumulate."""
        robot = Robot()
        robot.right(angle=45.0)
        robot.right(angle=45.0)
        
        state = robot.get_raw_state()
        assert state["heading"] == 90.0

    def test_forward_backward_forward(self):
        """Speed should reflect last command."""
        robot = Robot()
        robot.forward(speed=0.7)
        robot.backward(speed=0.3)
        robot.forward(speed=0.9)
        
        state = robot.get_raw_state()
        assert state["speed"] == 0.9

    def test_complex_sequence(self):
        """Complex command sequence should maintain coherent state."""
        robot = Robot()
        robot.forward(speed=0.5)
        robot.right(angle=90.0)
        robot.backward(speed=0.3)
        robot.left(angle=45.0)
        robot.stop()
        
        state = robot.get_raw_state()
        assert state["speed"] == 0.0
        expected_heading = (0 + 90 - 45) % 360
        assert state["heading"] == expected_heading
        
        history = robot.get_command_history()
        assert len(history) == 5


class TestSensorStateSimulation:
    """Test sensor state value simulation."""

    def test_read_state_updates_sensor_value(self):
        """read_state() should dynamically update sensor value."""
        robot = Robot()
        state1 = robot.read_state()
        initial_value = state1["state"]
        
        # After moving forward, sensor value should change
        robot.forward(speed=0.8)
        state2 = robot.read_state()
        moved_value = state2["state"]
        
        # Sensor should change based on speed
        assert moved_value != initial_value

    def test_sensor_state_bounded(self):
        """Sensor state should remain in 0-100 range."""
        robot = Robot()
        
        # Try many rotations and speeds
        for _ in range(10):
            robot.forward(speed=1.0)
            state = robot.read_state()
            assert 0.0 <= state["state"] <= 100.0
            
            robot.backward(speed=1.0)
            state = robot.read_state()
            assert 0.0 <= state["state"] <= 100.0

    def test_stopped_robot_sensor_stabilizes(self):
        """Stopped robot sensor should eventually stabilize."""
        robot = Robot()
        robot.stop()
        
        # Multiple reads should converge
        state1 = robot.read_state()
        state2 = robot.read_state()
        
        # Values should be similar (stabilizing)
        assert abs(state1["state"] - state2["state"]) < 5.0


class TestReset:
    """Test robot reset functionality."""

    def test_reset_clears_speed(self):
        """reset() should clear speed."""
        robot = Robot()
        robot.forward(speed=0.8)
        robot.reset()
        
        state = robot.get_raw_state()
        assert state["speed"] == 0.0

    def test_reset_clears_heading(self):
        """reset() should reset heading to 0."""
        robot = Robot()
        robot.right(angle=90.0)
        robot.reset()
        
        state = robot.get_raw_state()
        assert state["heading"] == 0.0

    def test_reset_clears_history(self):
        """reset() should clear command history."""
        robot = Robot()
        robot.forward(speed=0.5)
        robot.right(angle=45.0)
        
        assert len(robot.get_command_history()) == 2
        
        robot.reset()
        
        assert len(robot.get_command_history()) == 0


class TestCommandHistory:
    """Test command history tracking."""

    def test_history_records_all_commands(self):
        """Command history should record all commands."""
        robot = Robot()
        robot.forward(speed=0.5)
        robot.right(angle=45.0)
        robot.stop()
        
        history = robot.get_command_history()
        assert len(history) == 3
        assert history[0]["command"] == "forward"
        assert history[1]["command"] == "right"
        assert history[2]["command"] == "stop"

    def test_history_includes_params(self):
        """History entries should include command parameters."""
        robot = Robot()
        robot.forward(speed=0.7)
        
        history = robot.get_command_history()
        assert history[0]["params"]["speed"] == 0.7

    def test_history_post_state(self):
        """History should include state after command."""
        robot = Robot()
        robot.forward(speed=0.6)
        
        history = robot.get_command_history()
        assert "state_after" in history[0]
        assert history[0]["state_after"]["speed"] == 0.6

    def test_clear_history(self):
        """clear_history() should remove all entries."""
        robot = Robot()
        robot.forward(speed=0.5)
        robot.backward(speed=0.3)
        robot.clear_history()
        
        assert len(robot.get_command_history()) == 0


class TestReproducibility:
    """Test that robot behavior is deterministic and reproducible."""

    def test_same_commands_same_state(self):
        """Running same commands on two robots should produce same state."""
        robot1 = Robot()
        robot2 = Robot()
        
        # Run same command sequence
        for robot in [robot1, robot2]:
            robot.forward(speed=0.5)
            robot.right(angle=90.0)
            robot.backward(speed=0.3)
        
        state1 = robot1.get_raw_state()
        state2 = robot2.get_raw_state()
        
        assert state1["speed"] == state2["speed"]
        assert state1["heading"] == state2["heading"]

    def test_deterministic_sensor_reads(self):
        """Sensor reads should be consistent after same commands."""
        robot1 = Robot()
        robot2 = Robot()
        
        # Run same sequence
        for robot in [robot1, robot2]:
            robot.forward(speed=0.7)
            robot.right(angle=45.0)
        
        # Read state multiple times - should be reproducible
        states1 = [robot1.read_state() for _ in range(3)]
        states2 = [robot2.read_state() for _ in range(3)]
        
        # First reads should be similar (within rounding)
        assert abs(states1[0]["state"] - states2[0]["state"]) < 1.0


# ============================================================================
# Test Runner
# ============================================================================

def run_all_tests():
    """Run all tests and report results."""
    print("\n" + "=" * 70)
    print("PHASE 2 - FAKE ROBOT SDK UNIT TESTS")
    print("=" * 70 + "\n")
    
    # Run pytest with verbose output
    pytest.main([__file__, "-v", "--tb=short"])


if __name__ == "__main__":
    run_all_tests()
