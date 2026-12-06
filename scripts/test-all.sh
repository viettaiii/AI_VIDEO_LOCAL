#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/Library/Python/3.9/bin:$HOME/.local/bin:$PATH"
(cd apps/backend && uv run ruff check . && uv run pytest -q)
(cd apps/desktop && npm run typecheck && npm run lint && npm test && npm run build)
