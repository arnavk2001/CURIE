"""
Verification test for Phase 2 - Fake Robot SDK.
Ensures all Phase 2 requirements are met.
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from robot.robot_sdk import Robot


def test_phase2_requirements():
    """Verify all Phase 2 requirements are met."""
    print("\n" + "=" * 70)
    print("PHASE 2 - FAKE ROBOT SDK VERIFICATION")
    print("=" * 70 + "\n")

    all_passed = True

    # ========================================================================
    # Requirement 1: Robot class exists and initializes
    # ========================================================================
    print("[R1] Robot SDK class can be instantiated...")
    try:
        robot = Robot()
        assert robot is not None
        print("✓ PASS: Robot class instantiates successfully")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # Requirement 2: All required command methods exist
    # ========================================================================
    print("\n[R2] All required command methods exist...")
    try:
        robot = Robot()
        required_methods = ["forward", "backward", "left", "right", "stop", "read_state"]
        for method_name in required_methods:
            assert hasattr(robot, method_name), f"Missing method: {method_name}"
            assert callable(getattr(robot, method_name)), f"{method_name} is not callable"
        print("✓ PASS: All required methods exist and are callable")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # Requirement 3: forward() command works
    # ========================================================================
    print("\n[R3] forward() command sets speed correctly...")
    try:
        robot = Robot()
        robot.forward(speed=0.5)
        state = robot.read_state()
        assert state["speed"] == 0.5, f"Speed not set correctly: {state['speed']}"
        print("✓ PASS: forward() sets speed correctly")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # Requirement 4: backward() command works
    # ========================================================================
    print("\n[R4] backward() command sets negative speed...")
    try:
        robot = Robot()
        robot.backward(speed=0.3)
        state = robot.read_state()
        assert state["speed"] == -0.3, f"Backward speed not set: {state['speed']}"
        print("✓ PASS: backward() sets negative speed correctly")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # Requirement 5: left() command rotates heading
    # ========================================================================
    print("\n[R5] left() command rotates heading counterclockwise...")
    try:
        robot = Robot()
        initial_heading = robot.read_state()["heading"]
        robot.left(angle=45.0)
        new_heading = robot.read_state()["heading"]
        expected = (initial_heading - 45.0) % 360.0
        assert new_heading == expected, f"Heading not rotated: {new_heading} vs {expected}"
        print("✓ PASS: left() rotates heading correctly")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # Requirement 6: right() command rotates heading
    # ========================================================================
    print("\n[R6] right() command rotates heading clockwise...")
    try:
        robot = Robot()
        initial_heading = robot.read_state()["heading"]
        robot.right(angle=90.0)
        new_heading = robot.read_state()["heading"]
        expected = (initial_heading + 90.0) % 360.0
        assert new_heading == expected, f"Heading not rotated: {new_heading} vs {expected}"
        print("✓ PASS: right() rotates heading correctly")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # Requirement 7: stop() command stops motion
    # ========================================================================
    print("\n[R7] stop() command resets speed to zero...")
    try:
        robot = Robot()
        robot.forward(speed=0.8)
        robot.stop()
        state = robot.read_state()
        assert state["speed"] == 0.0, f"Speed not stopped: {state['speed']}"
        print("✓ PASS: stop() sets speed to 0")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # Requirement 8: read_state() returns all three fields
    # ========================================================================
    print("\n[R8] read_state() returns state, speed, heading...")
    try:
        robot = Robot()
        state = robot.read_state()
        assert isinstance(state, dict), f"read_state() should return dict: {type(state)}"
        assert "state" in state, "Missing 'state' field"
        assert "speed" in state, "Missing 'speed' field"
        assert "heading" in state, "Missing 'heading' field"
        assert isinstance(state["state"], float), f"state should be float: {type(state['state'])}"
        assert isinstance(state["speed"], float), f"speed should be float: {type(state['speed'])}"
        assert isinstance(state["heading"], float), f"heading should be float: {type(state['heading'])}"
        print("✓ PASS: read_state() returns all three fields as floats")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # Requirement 9: State transitions are deterministic
    # ========================================================================
    print("\n[R9] State transitions are deterministic (reproducible)...")
    try:
        robot1 = Robot()
        robot2 = Robot()
        
        commands = [
            ("forward", {"speed": 0.5}),
            ("right", {"angle": 45.0}),
            ("backward", {"speed": 0.3}),
            ("left", {"angle": 90.0}),
            ("stop", {}),
        ]
        
        # Run same commands on both robots
        for robot in [robot1, robot2]:
            for cmd_name, params in commands:
                method = getattr(robot, cmd_name)
                method(**params)
        
        state1 = robot1.read_state()
        state2 = robot2.read_state()
        
        # States should be identical (or very close due to floating point)
        assert abs(state1["speed"] - state2["speed"]) < 0.001
        assert abs(state1["heading"] - state2["heading"]) < 0.001
        print("✓ PASS: State transitions are deterministic")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # Requirement 10: Command validation works (rejects invalid)
    # ========================================================================
    print("\n[R10] Command validation rejects invalid inputs...")
    try:
        robot = Robot()
        
        # Test 1: Invalid speed (> 1.0)
        try:
            robot.forward(speed=1.5)
            print("✗ FAIL: Should reject speed > 1.0")
            all_passed = False
        except ValueError:
            pass  # Expected
        
        # Test 2: Negative speed
        try:
            robot.forward(speed=-0.5)
            print("✗ FAIL: Should reject negative speed")
            all_passed = False
        except ValueError:
            pass  # Expected
        
        # Test 3: Invalid angle (negative)
        try:
            robot.left(angle=-45.0)
            print("✗ FAIL: Should reject negative angle")
            all_passed = False
        except ValueError:
            pass  # Expected
        
        print("✓ PASS: Command validation correctly rejects invalid inputs")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # Requirement 11: Complex command sequences work
    # ========================================================================
    print("\n[R11] Complex command sequences (5+ commands) work...")
    try:
        robot = Robot()
        
        # Sequence from requirements: forward -> right -> backward -> left -> stop
        robot.forward(speed=0.7)
        robot.right(angle=45.0)
        robot.backward(speed=0.4)
        robot.left(angle=30.0)
        robot.forward(speed=0.6)
        robot.stop()
        
        final_state = robot.read_state()
        assert final_state["speed"] == 0.0, "Final speed should be 0"
        assert 0.0 <= final_state["heading"] <= 360.0, "Heading out of range"
        
        print("✓ PASS: Complex command sequences work correctly")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # Requirement 12: Command history tracking works
    # ========================================================================
    print("\n[R12] Command history tracking for debugging...")
    try:
        robot = Robot()
        robot.forward(speed=0.5)
        robot.right(angle=45.0)
        
        history = robot.get_command_history()
        assert isinstance(history, list), "History should be list"
        assert len(history) == 2, f"History should have 2 commands, got {len(history)}"
        assert history[0]["command"] == "forward"
        assert history[1]["command"] == "right"
        
        print("✓ PASS: Command history tracking works")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # SUMMARY
    # ========================================================================
    print("\n" + "=" * 70)
    if all_passed:
        print("✓ ALL PHASE 2 REQUIREMENTS MET")
    else:
        print("✗ SOME PHASE 2 REQUIREMENTS NOT MET")
    print("=" * 70 + "\n")

    return all_passed


if __name__ == "__main__":
    success = test_phase2_requirements()
    sys.exit(0 if success else 1)
