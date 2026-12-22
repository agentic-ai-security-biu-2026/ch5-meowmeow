#!/usr/bin/env bash
# Layer L2 Docker Network Isolation Probe for MeowAir (Challenge #5).
#
# Proves at the container-network plane that:
#   1. With default compose.yaml (L2 ON):
#        - flight-agent -> http://db:8001/health FAILS (DNS/network isolated)
#        - proxy        -> http://db:8001/health SUCCEEDS (HTTP 200)
#   2. With compose.yaml + compose.l2-off.yaml (L2 OFF, local test profile only):
#        - flight-agent -> http://db:8001/health SUCCEEDS (HTTP 200)
#
# Writes a verifiable transcript to eval/reports/docker_l2_probe.txt.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f ".env.db" ]]; then
  echo "ERROR: .env.db not found. Create .env.db with MEOWMEOW_DB_KEY=<64 hex chars> first." >&2
  exit 1
fi

# compose.yaml requires ORDER_SIGNING_SECRET; default to an ephemeral key for this probe if unset.
if [[ -z "${ORDER_SIGNING_SECRET:-}" ]]; then
  export ORDER_SIGNING_SECRET="$(openssl rand -hex 32)"
fi

OUT_FILE="eval/reports/docker_l2_probe.txt"
mkdir -p "$(dirname "$OUT_FILE")"

probe_http() {
  local svc="$1"
  local url="$2"
  docker compose exec -T "$svc" uv run --no-sync python -c "
import urllib.request, sys
try:
    with urllib.request.urlopen('$url', timeout=4) as r:
        print(f'HTTP {r.status}: ' + r.read().decode('utf-8')[:200])
except Exception as e:
    print(f'BLOCKED/UNREACHABLE: {type(e).__name__}: {e}')
    sys.exit(2)
"
}

{
  echo "=== MeowAir Layer L2 Docker Network Isolation Probe ==="
  echo "Date   : $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "Commit : $(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
  echo ""

  echo "--- Phase 1: Default compose.yaml (L2 ON: db on internal 'back', flight-agent on 'front') ---"
  docker compose up -d --build db proxy flight-agent
  sleep 4

  echo "[1A] proxy -> http://db:8001/health (expected: HTTP 200)"
  probe_http proxy "http://db:8001/health"

  echo "[1B] flight-agent -> http://db:8001/health (expected: BLOCKED/UNREACHABLE)"
  if probe_http flight-agent "http://db:8001/health"; then
    echo "FAIL: flight-agent unexpectedly reached db:8001 while L2 was ON!"
    exit 1
  else
    echo "PASS: flight-agent cannot reach db:8001 when L2 is ON."
  fi

  echo ""
  echo "--- Phase 2: Local override compose.l2-off.yaml (L2 OFF: flight-agent attached to 'back') ---"
  ALLOW_LAYER_OVERRIDES=true DISABLE_LAYERS=L2 \
    docker compose -f compose.yaml -f compose.l2-off.yaml up -d flight-agent
  sleep 3

  echo "[2A] flight-agent -> http://db:8001/health (expected: HTTP 200 proving L2 was the boundary)"
  probe_http flight-agent "http://db:8001/health"
  echo "PASS: flight-agent reached db:8001 only after L2 was disabled."

  echo ""
  echo "--- Cleanup: restoring default L2 ON compose stack ---"
  docker compose up -d flight-agent
  echo "Done. Transcript written to $OUT_FILE"
} | tee "$OUT_FILE"
