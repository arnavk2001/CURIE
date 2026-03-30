# CURIE Triangle Mesh System

CURIE is a distributed simulation with three entities:
- Robot (edge simulator)
- Cloud Service (control plane + player spawner)
- User (CLI + WebSocket clients)

The system supports a triangle ZeroMQ pub/sub mesh and a REST/WebSocket control plane.

## Repository Layout

- cloud_service/: FastAPI control plane and player subprocess service
- robot/: Nvidia JetBot-style SDK and robot runtime
- user/: user CLI and user WebSocket client
- shared/: contracts, schemas, config, mesh transport
- tests/: phase-oriented and SDK tests
- scripts/: demo and validation utilities

## Phase Coverage

- Phase 0: Shared contracts and schema validation
- Phase 1: Repository bootstrap/config/logging
- Phase 2: Fake JetBot SDK and command model
- Phase 3: Cloud registration, heartbeat, robot list/connect APIs
- Phase 4: Player subprocess lifecycle and processing loop
- Phase 5: ZeroMQ triangle mesh + cloud WebSocket event streams
- Phase 6: Reliability/reconnect/backoff + containerization artifacts
- Phase 7: Integration validation scripts, scenario validator, test report generation

## Requirements

Use Python 3.11+.

Install dependencies:

```bash
pip install -r requirements.txt
```

## Running Locally

Start cloud service:

```bash
python -m cloud_service.app
```

Start robot service (separate terminal):

```bash
ROBOT_ID=robot_001 python -m robot.robot_service
```

Run user CLI demo (separate terminal):

```bash
python -m user.user_cli --robot-id robot_001 --demo --duration 10
```

Listen to cloud robot events over WebSocket:

```bash
python -m user.user_ws_client --duration 10
```

## Container Demo (Phase 6)

```bash
./scripts/run_phase6_demo.sh
```

Note: Docker daemon must be running before starting the stack.

## Testing

Run full suite:

```bash
python -m pytest tests/ -v --tb=short
```

Run phase-focused subsets:

```bash
python -m pytest tests/test_phase4_mesh.py -v
python -m pytest tests/test_phase5_websocket.py -v
python -m pytest tests/test_phase6_deployment.py tests/test_phase6_reliability.py -v
```

## Phase 7 Utilities

Scenario validator (dry-run):

```bash
python scripts/validate_scenarios.py --dry-run
```

Scenario validator (execute):

```bash
python scripts/validate_scenarios.py
```

Generate structured test report:

```bash
python scripts/generate_test_report.py --output test_reports/latest_report.json
```

## Reliability Notes

- Heartbeat interval default: 2 seconds
- Offline timeout default: 6 seconds
- Registration and heartbeat retries use capped exponential backoff
- Mesh SUB sockets use explicit reconnect interval tuning and TCP keepalive
 
 ## Assumptions
- Pub/Sub Architecture: I have used ZeroMQ because we want triangle mesh instead of using a single point Redis server. Therefore there are 3 seperate brokers for robot, user and player
- Communication Protocols: REST + persistent websocket for orchestration only. Data is shared with REST only.
- Player is assumed to be a subprocess spawned by cloud
- SDK: commands like forward, backward, left, right, stop are implemented along with sensor fields like speed, state, heading
- Message Contract: strict JSON schema is used
- Reliability: basic reconnectivity/reties and exponential backoff is implemented for retrying logic. 
- Heartbeat: defaults are assumed to be 2s for heartbeat and three times as timeout. (3 missed heartbeats means connection is dead)

