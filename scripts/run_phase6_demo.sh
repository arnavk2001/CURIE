#!/usr/bin/env bash
set -euo pipefail

# Phase 6 demo launcher for containerized CURIE stack.
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

echo "[Phase6] Building and starting cloud + robot services..."
docker compose up --build -d cloud-service robot-service

echo "[Phase6] Running optional demo clients (CLI + WebSocket) for a short session..."
docker compose --profile demo up --build --abort-on-container-exit user-cli user-ws || true

echo "[Phase6] Stopping stack..."
docker compose down

echo "[Phase6] Completed."
