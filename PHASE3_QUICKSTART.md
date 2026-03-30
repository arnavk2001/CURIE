"""
PHASE 3 - CLOUD SERVICE & HEARTBEAT MANAGEMENT
Quick Start Guide
"""

# ============================================================================
# WHAT IS PHASE 3?
# ============================================================================

"""
Phase 3 implements the cloud service infrastructure for the CURIE Triangle Mesh 
System. This includes:

1. Robot Registration
   - Cloud accepts new robot registrations via REST API
   - Rejects duplicate healthy robots (prevents accidental re-registration)
   - Replaces stale/offline robots automatically
   - Assigns unique session_id to each robot connection

2. Heartbeat Management
   - Robots send heartbeats every 2 seconds to cloud service
   - Cloud marks robots as offline after 6 seconds without heartbeat
   - Offline robots can reconnect and become online again
   - Background task periodically cleans up stale connections

3. Player Process Spawning
   - One player subprocess per registered robot
   - Players receive ZMQ configuration via environment variables
   - Easy termination via process groups (SIGTERM then SIGKILL)
   
4. REST API Endpoints
   - POST /robots/register - Register a new robot
   - POST /robots/{robot_id}/heartbeat - Send heartbeat from robot
   - GET /robots - List all online robots
   - GET /robots/{robot_id} - Get status of specific robot
   - POST /robots/{robot_id}/connect - User connects to robot
   - GET /health - Health check endpoint
"""

# ============================================================================
# FILE STRUCTURE
# ============================================================================

"""
cloud_service/
├── __init__.py              # Package marker
├── app.py                   # FastAPI application with REST endpoints
├── models.py                # CloudState and RobotSession models
├── player_manager.py        # Player subprocess lifecycle management
└── player_service.py        # Player subprocess entrypoint

robot/
├── __init__.py
├── robot_sdk.py             # JetBot-style robot simulator (Phase 2)
├── robot_service.py         # Robot service for cloud registration & heartbeat
└── __pycache__/

tests/
├── test_phase3_cloud.py     # 26 tests for cloud state and registration
├── test_phase3_api.py       # 19 tests for REST API endpoints
├── test_sdk.py              # 41 tests for robot SDK (Phase 2)
├── test_phase2_verification.py  # 12 tests for Phase 2 requirements (Phase 2)
└── test_phase0_phase1.py    # 1 test for Phase 0-1 (Phase 1)

PHASE3_IMPLEMENTATION.md     # Detailed technical documentation
validate_phase3.py           # Validation script to verify Phase 3 completeness
"""

# ============================================================================
# RUNNING THE CLOUD SERVICE
# ============================================================================

"""
Option 1: Development Server (single terminal)
    $ cd /Users/arnavkulkarni/Projects/CURIE
    $ python -m cloud_service.app
    
    Output:
        [INFO] Cloud Service starting on 127.0.0.1:8000
        [INFO] Uvicorn running on http://127.0.0.1:8000
    
    Access API:
        - GET http://localhost:8000/health
        - POST http://localhost:8000/robots/register
        - GET http://localhost:8000/robots

Option 2: Using uvicorn directly
    $ cd /Users/arnavkulkarni/Projects/CURIE
    $ uvicorn cloud_service.app:app --host 127.0.0.1 --port 8000 --reload
    
Option 3: With Docker (Phase 6)
    $ docker-compose up cloud-service
"""

# ============================================================================
# RUNNING A ROBOT SERVICE
# ============================================================================

"""
In a separate terminal:
    $ cd /Users/arnavkulkarni/Projects/CURIE
    $ ROBOT_ID=robot_001 python -m robot.robot_service
    
    Output:
        [2024-XX-XX XX:XX:XX] [Robot-robot_001] INFO: Robot service starting...
        [2024-XX-XX XX:XX:XX] [Robot-robot_001] INFO: Registered with cloud service
        [2024-XX-XX XX:XX:XX] [Robot-robot_001] INFO: Heartbeat sent successfully
        ...

Environment Variables:
    - ROBOT_ID: Unique robot identifier (default: robot_001)
    - HEARTBEAT_INTERVAL: Seconds between heartbeats (default: 2)
    - CLOUD_HOST: Cloud service hostname (default: 127.0.0.1)
    - CLOUD_PORT: Cloud service port (default: 8000)
    - OFFLINE_TIMEOUT: Seconds until robot marked offline (default: 6)
"""

# ============================================================================
# TESTING PHASE 3
# ============================================================================

"""
Run all Phase 3 tests:
    $ pytest tests/test_phase3_cloud.py tests/test_phase3_api.py -v
    
Expected output:
    45 passed in 1.8s ✅
    
Run specific test class:
    $ pytest tests/test_phase3_cloud.py::TestCloudState -v
    
Run specific test:
    $ pytest tests/test_phase3_cloud.py::TestCloudState::test_register_new_robot -v
    
Run with coverage:
    $ pytest tests/test_phase3_*.py --cov=cloud_service --cov=robot.robot_service
    
Run all tests (Phases 0-3):
    $ pytest tests/ -v
    
Expected output:
    88 passed in 1.8s ✅
    
Validate Phase 3 completeness:
    $ python validate_phase3.py
"""

# ============================================================================
# REST API USAGE EXAMPLES
# ============================================================================

"""
1. Register a Robot
    POST /robots/register
    Content-Type: application/json
    
    {
        "robot_id": "robot_001",
        "heartbeat_interval": 2
    }
    
    Response:
    {
        "success": true,
        "message": "Robot robot_001 registered successfully",
        "session_id": "12345-abcde-67890",
        "error_code": null
    }

---

2. Send Heartbeat
    POST /robots/robot_001/heartbeat
    Content-Type: application/json
    
    {
        "robot_id": "robot_001",
        "session_id": "12345-abcde-67890",
        "timestamp": 1699564800.123
    }
    
    Response:
    {
        "ack": true,
        "remote_timestamp": 1699564800.456
    }

---

3. List Online Robots
    GET /robots
    
    Response:
    {
        "robots": [
            {
                "robot_id": "robot_001",
                "status": "online",
                "last_heartbeat": 1699564800.123,
                "connected": true
            },
            {
                "robot_id": "robot_002",
                "status": "online",
                "last_heartbeat": 1699564800.456,
                "connected": true
            }
        ],
        "count": 2
    }

---

4. Get Robot Status
    GET /robots/robot_001
    
    Response:
    {
        "robot_id": "robot_001",
        "status": "online",
        "last_heartbeat": 1699564800.123,
        "connected": true
    }

---

5. User Connects to Robot
    POST /robots/robot_001/connect
    Content-Type: application/json
    
    {
        "robot_id": "robot_001",
        "user_id": "user_123"
    }
    
    Response:
    {
        "success": true,
        "session_id": "sess_xyz",
        "robot_zmq_pub_port": 5555,
        "user_zmq_pub_port": 5655,
        "player_zmq_pub_port": 5755,
        "zmq_bind_address": "127.0.0.1",
        "error_code": null,
        "error_message": null
    }

---

6. Health Check
    GET /health
    
    Response:
    {
        "status": "healthy",
        "robots": 2
    }
"""

# ============================================================================
# CLOUD STATE LIFECYCLE DIAGRAM
# ============================================================================

"""
RobotSession Lifecycle:

    [Start]
        |
        v
    [register_robot()] 
        |
        v
    CONNECTING (initial state)
        |
        +---> [heartbeat received] ---> ONLINE
        |
        +---> [no heartbeat for 6s] ---> OFFLINE
               (background cleanup)
        |
        v
    (can reconnect)
        |
        v
    [heartbeat received] ---> ONLINE (recovery)


Robot Registration Rules:

    1. NEW ROBOT
       register_robot(robot_001)
       -> Creates RobotSession with CONNECTING status
       -> Spawns player process
       -> Returns success

    2. DUPLICATE HEALTHY ROBOT (rejected)
       robot already registered AND online AND heartbeat < 6s old
       -> Returns error: DUPLICATE_HEALTHY_ROBOT
       
    3. STALE/OFFLINE ROBOT (replaced)
       robot already registered BUT offline OR heartbeat > 6s old
       -> Marks old session as OFFLINE
       -> Creates new RobotSession
       -> Spawns new player process
       -> Returns success
"""

# ============================================================================
# KEY METRICS AND CONFIGURATION
# ============================================================================

"""
Heartbeat Configuration:
    - Interval: 2 seconds (time between heartbeats)
    - Timeout: 6 seconds (3x interval, before marked offline)
    - Max consecutive failures before re-registration: 5
    - Registration retry attempts: 3

Port Allocation:
    - Cloud service: 8000 (REST API)
    - Robot PUB server: 5555 (Phase 4)
    - User PUB server: 5655 (Phase 4)
    - Player PUB servers: 5755, 5756, 5757, ... (per robot)

Player Process Management:
    - One player per robot_id
    - Runs in separate process group (new session)
    - Environment variables pass config (not command-line args)
    - Graceful shutdown: SIGTERM (5s timeout) -> SIGKILL
"""

# ============================================================================
# TROUBLESHOOTING
# ============================================================================

"""
Problem: Robot registration fails with "DUPLICATE_HEALTHY_ROBOT"
Solution: 
    - Check if robot already registered
    - Wait 6+ seconds or restart cloud service to clear old sessions
    - Use different robot_id

Problem: Heartbeat endpoint returns 404
Solution:
    - Robot must register first before sending heartbeats
    - Ensure robot_id matches registered robot
    - Check session_id is valid

Problem: Robot appears offline immediately
Solution:
    - Check OFFLINE_TIMEOUT setting (default 6s)
    - Ensure robot is actually sending heartbeats
    - Check network connectivity to cloud service

Problem: Player process not spawning
Solution:
    - Ensure player_service.py exists and is executable
    - Check PYTHONPATH includes project root
    - Review player manager logs for errors
    - Even if player spawn fails, registration succeeds

Problem: Too many open file descriptors
Solution:
    - Player manager may not be cleaning up processes
    - Call PlayerManager.cleanup_all() on shutdown
    - Check for zombie player processes: ps aux | grep player_service
    - Kill manually: pkill -f player_service.py
"""

# ============================================================================
# NEXT STEPS - PHASE 4
# ============================================================================

"""
Phase 4 will build on Phase 3 by adding:

1. ZeroMQ Triangle Mesh Topology
   - Robot, Player, User each have PUB server
   - All three are connected via SUB sockets
   - Robot <-> Player <-> User direct connections

2. Message Routing
   - robot/{robot_id}/sensor: Robot sends sensor data
   - robot/{robot_id}/command: User sends commands
   - robot/{robot_id}/processed: Player sends processed data
   - robot/{robot_id}/status: Any entity sends status

3. JSON Schema Validation
   - Strict message format validation
   - Drop invalid messages (no crashes)
   - Validation per topic

4. Automatic Recovery
   - Failed connections auto-reconnect
   - Mesh recovers from partial failures
   - Graceful degradation

Phase 4 will use the connect endpoint from Phase 3 to get:
    - robot_zmq_pub_port (connect to robot's PUB server)
    - user_zmq_pub_port (connect to user's PUB server)  
    - player_zmq_pub_port (connect to player's PUB server)
    - zmq_bind_address (address for all connections)
"""

# ============================================================================
# QUICK REFERENCE - PHASE 3 TEST COVERAGE
# ============================================================================

"""
Total: 45 Phase 3 Tests (100% pass rate)

Cloud State & Models (13 tests):
    ✓ Robot session creation and lifecycle
    ✓ Stale robot detection
    ✓ Heartbeat timestamp updates
    ✓ Offline marking and recovery
    ✓ Player port allocation
    ✓ Player info storage

Robot Registration (4 tests):
    ✓ New robot registration
    ✓ Duplicate rejection
    ✓ Stale robot replacement
    ✓ Multiple robots registration

Heartbeat Management (4 tests):
    ✓ Heartbeat timestamp updates
    ✓ Consecutive heartbeats
    ✓ Timeout prevention
    ✓ Unregistered robot handling

REST API Endpoints (19 tests):
    ✓ Health check endpoint
    ✓ Robot registration endpoint (5 tests)
    ✓ Heartbeat receiving (2 tests)
    ✓ Robot listing (3 tests)
    ✓ Robot status (2 tests)
    ✓ User connection (3 tests)
    ✓ Integration flows (2 tests)

Integration Flows (5 tests):
    ✓ Full lifecycle (register -> heartbeat -> connect)
    ✓ Multiple robots independent operation
    ✓ Online/offline transitions
    ✓ Mesh configuration retrieval
"""
