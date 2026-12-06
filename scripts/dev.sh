#!/usr/bin/env bash
# Starts backend (127.0.0.1:8765) and the web UI (http://localhost:1420). Ctrl+C stops both.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/Library/Python/3.9/bin:$HOME/.local/bin:$PATH"
command -v uv >/dev/null || { echo "uv not found. See docs/development/DEVELOPMENT_SETUP.md"; exit 1; }
command -v ffmpeg >/dev/null || echo "WARNING: ffmpeg not found; rendering will be unavailable"
(cd apps/backend && uv run python -m app.main) &
BACK=$!
trap 'kill $BACK 2>/dev/null' EXIT INT TERM
(cd apps/desktop && npm run dev)
