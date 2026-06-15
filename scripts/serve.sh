#!/usr/bin/env bash
#
# serve.sh — launch the Idea CRM web app.
#
# Usage:
#   scripts/serve.sh            # http://127.0.0.1:8000
#   scripts/serve.sh 9000       # custom port
#
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PORT="${1:-8000}"
exec python3 "$ROOT/web/app.py" --port "$PORT"
