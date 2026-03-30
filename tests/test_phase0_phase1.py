"""
Verification tests for Phase 0 & Phase 1 requirements.
Tests that shared contracts and configuration are properly defined.
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.config import (
    HEARTBEAT_INTERVAL,
    OFFLINE_TIMEOUT,
    HEARTBEAT_TIMEOUT_MULTIPLIER,
    ZMQ_BASE_PORT,
    get_sensor_topic,
    get_command_topic,
    get_processed_topic,
    get_status_topic,
    MessageType,
    EntityType,
)
from shared.schemas import (
    MessageEnvelope,
    SensorData,
    CommandData,
    ProcessedData,
    StatusData,
    RegisterRobotRequest,
    HeartbeatRequest,
    ListRobotsResponse,
    ConnectRobotRequest,
    ConnectRobotResponse,
    MessageValidator,
)
from shared.logging_config import StructuredLogger, get_logger


def test_phase0_phase1_contracts():
    """Test that Phase 0 & 1 requirements are met."""
    print("\n" + "=" * 70)
    print("PHASE 0 & 1 VERIFICATION TEST SUITE")
    print("=" * 70 + "\n")

    all_passed = True

    # ========================================================================
    # Phase 0: Shared Contracts & Schemas
    # ========================================================================
    print("[PHASE 0] SHARED CONTRACTS & SCHEMAS")
    print("-" * 70)

    # Test 1: Configuration constants are defined
    print("\n[TEST 1] Configuration constants are defined...")
    try:
        assert HEARTBEAT_INTERVAL == 2, f"HEARTBEAT_INTERVAL should be 2, got {HEARTBEAT_INTERVAL}"
        assert OFFLINE_TIMEOUT == 6, f"OFFLINE_TIMEOUT should be 6, got {OFFLINE_TIMEOUT}"
        assert HEARTBEAT_TIMEOUT_MULTIPLIER == 3, f"HEARTBEAT_TIMEOUT_MULTIPLIER should be 3"
        assert ZMQ_BASE_PORT == 5555, f"ZMQ_BASE_PORT should be 5555, got {ZMQ_BASE_PORT}"
        print("✓ PASS: All configuration constants correctly defined")
    except AssertionError as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # Test 2: Topic templates work correctly
    print("\n[TEST 2] Topic templates generate correct topic names...")
    try:
        robot_id = "robot_001"
        sensor_topic = get_sensor_topic(robot_id)
        command_topic = get_command_topic(robot_id)
        processed_topic = get_processed_topic(robot_id)
        status_topic = get_status_topic(robot_id)

        assert sensor_topic == "robot/robot_001/sensor", f"Unexpected sensor topic: {sensor_topic}"
        assert command_topic == "robot/robot_001/command", f"Unexpected command topic: {command_topic}"
        assert processed_topic == "robot/robot_001/processed", f"Unexpected processed topic: {processed_topic}"
        assert status_topic == "robot/robot_001/status", f"Unexpected status topic: {status_topic}"
        print("✓ PASS: All topic templates generate correctly")
    except AssertionError as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # Test 3: Message type constants exist
    print("\n[TEST 3] Message type constants are defined...")
    try:
        assert hasattr(MessageType, 'HEARTBEAT')
        assert hasattr(MessageType, 'SENSOR')
        assert hasattr(MessageType, 'COMMAND')
        assert hasattr(MessageType, 'PROCESSED')
        assert hasattr(MessageType, 'STATUS')
        print("✓ PASS: All message types defined")
    except AssertionError as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # Test 4: Entity type constants exist
    print("\n[TEST 4] Entity type constants are defined...")
    try:
        assert hasattr(EntityType, 'ROBOT')
        assert hasattr(EntityType, 'PLAYER')
        assert hasattr(EntityType, 'USER')
        assert hasattr(EntityType, 'CLOUD')
        print("✓ PASS: All entity types defined")
    except AssertionError as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # Test 5: Message schemas validate correctly
    print("\n[TEST 5] Message schemas validate sensor data...")
    try:
        sensor = SensorData(state=25.5, speed=0.5, heading=45.0)
        assert sensor.state == 25.5
        assert sensor.speed == 0.5
        assert sensor.heading == 45.0
        print("✓ PASS: SensorData schema works correctly")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # Test 6: Command validation works
    print("\n[TEST 6] Command data validation rejects invalid commands...")
    try:
        valid_cmd = CommandData(command="forward", parameters={"speed": 0.5})
        assert valid_cmd.command == "forward"
        print("✓ PASS: Valid command accepted")

        try:
            invalid_cmd = CommandData(command="invalid_command")
            print("✗ FAIL: Invalid command should have been rejected")
            all_passed = False
        except Exception:
            print("✓ PASS: Invalid command rejected as expected")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # Test 7: Message envelope structure
    print("\n[TEST 7] Message envelope can serialize/deserialize...")
    try:
        envelope = MessageEnvelope(
            source="robot",
            robot_id="robot_001",
            message_type="sensor",
            payload={"state": 25.5, "speed": 0.5, "heading": 45.0}
        )
        json_str = envelope.to_json()
        assert isinstance(json_str, str)
        assert "robot_001" in json_str

        envelope2 = MessageEnvelope.from_json(json_str)
        assert envelope2.robot_id == "robot_001"
        assert envelope2.message_type == "sensor"
        print("✓ PASS: MessageEnvelope serialization/deserialization works")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # Test 8: Message validator
    print("\n[TEST 8] MessageValidator detects invalid messages...")
    try:
        valid_data = {
            "state": 25.5,
            "speed": 0.5,
            "heading": 45.0,
            "timestamp": 1699564800.123
        }
        assert MessageValidator.validate_sensor_data(valid_data) is True

        invalid_data = {"state": "not_a_number"}
        assert MessageValidator.validate_sensor_data(invalid_data) is False
        print("✓ PASS: MessageValidator works correctly")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # Test 9: Control API request/response schemas
    print("\n[TEST 9] Control API request/response schemas work...")
    try:
        reg_req = RegisterRobotRequest(robot_id="robot_001")
        assert reg_req.robot_id == "robot_001"

        hb_req = HeartbeatRequest(robot_id="robot_001", session_id="sess_123")
        assert hb_req.robot_id == "robot_001"

        conn_resp = ConnectRobotResponse(
            success=True,
            session_id="sess_123",
            robot_zmq_pub_port=5555,
            user_zmq_pub_port=5655,
            player_zmq_pub_port=5755,
            zmq_bind_address="127.0.0.1"
        )
        assert conn_resp.success is True
        print("✓ PASS: Control API schemas work")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # Phase 1: Repository Bootstrap
    # ========================================================================
    print("\n" + "=" * 70)
    print("[PHASE 1] REPOSITORY BOOTSTRAP")
    print("-" * 70)

    # Test 10: Directory structure exists
    print("\n[TEST 10] Required directory structure exists...")
    try:
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        required_dirs = [
            "shared", "robot", "cloud_service", "user", "tests", "scripts"
        ]
        for dir_name in required_dirs:
            dir_path = os.path.join(base_path, dir_name)
            assert os.path.isdir(dir_path), f"Missing directory: {dir_name}"
        print("✓ PASS: All required directories exist")
    except AssertionError as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # Test 11: Required shared modules exist
    print("\n[TEST 11] Required shared modules exist...")
    try:
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        required_files = [
            "shared/config.py",
            "shared/schemas.py",
            "shared/logging_config.py",
            "requirements.txt"
        ]
        for file_name in required_files:
            file_path = os.path.join(base_path, file_name)
            assert os.path.isfile(file_path), f"Missing file: {file_name}"
        print("✓ PASS: All required shared modules exist")
    except AssertionError as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # Test 12: Logging system can be initialized
    print("\n[TEST 12] Structured logging system can be initialized...")
    try:
        StructuredLogger.setup(entity_type="test", session_id="test_session")
        logger = get_logger("test")
        assert logger is not None
        print("✓ PASS: Logging system initialized successfully")
    except Exception as e:
        print(f"✗ FAIL: {e}")
        all_passed = False

    # ========================================================================
    # SUMMARY
    # ========================================================================
    print("\n" + "=" * 70)
    if all_passed:
        print("✓ ALL TESTS PASSED - Phase 0 & 1 Requirements Met!")
    else:
        print("✗ SOME TESTS FAILED - Please review above")
    print("=" * 70 + "\n")

    return all_passed


if __name__ == "__main__":
    success = test_phase0_phase1_contracts()
    sys.exit(0 if success else 1)
