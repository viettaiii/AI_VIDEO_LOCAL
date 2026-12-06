#!/usr/bin/env bash
# Builds the backend into a single-file executable with PyInstaller (fetched on the fly by uv) and copies it to
# apps/desktop/src-tauri/binaries/lacs-backend-<target-triple>, the name Tauri's externalBin expects.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/Library/Python/3.9/bin:$HOME/.local/bin:$PATH"
command -v uv >/dev/null || { echo "uv not found. Install: curl -LsSf https://astral.sh/uv/install.sh | sh  (or: python3 -m pip install --user uv)"; exit 1; }

TRIPLE="${LACS_TARGET_TRIPLE:-aarch64-apple-darwin}"
OUT="apps/desktop/src-tauri/binaries"
WORK="apps/backend/build/pyinstaller"
mkdir -p "$OUT"

cd apps/backend
uv run --with pyinstaller pyinstaller desktop_entry.py \
  --name lacs-backend --onefile --noconfirm --clean \
  --distpath build/dist --workpath "build/pyinstaller" --specpath build/pyinstaller \
  --paths . \
  --add-data "$PWD/alembic:alembic" \
  --add-data "$PWD/alembic.ini:." \
  --collect-submodules app \
  --collect-submodules uvicorn \
  --collect-submodules alembic \
  --collect-submodules sqlalchemy.dialects.sqlite \
  --hidden-import multipart \
  --hidden-import h11
cd ../..
cp apps/backend/build/dist/lacs-backend "$OUT/lacs-backend-$TRIPLE"
chmod +x "$OUT/lacs-backend-$TRIPLE"
echo "sidecar: $OUT/lacs-backend-$TRIPLE ($(du -h "$OUT/lacs-backend-$TRIPLE" | cut -f1))"
