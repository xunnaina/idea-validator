#!/usr/bin/env bash
set -euo pipefail

GATEWAY_URL="${GATEWAY_URL:-http://localhost:8001}"
UI_URL="${UI_URL:-http://localhost:8002}"

echo "Checking Gateway health & ready..."
curl -fsS "${GATEWAY_URL}/health"
curl -fsS "${GATEWAY_URL}/ready"

echo "Checking UI health & ready..."
curl -fsS "${UI_URL}/health"
curl -fsS "${UI_URL}/ready"

echo "Smoke tests passed!"
