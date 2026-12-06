#!/usr/bin/env bash
# Builds the macOS (Apple Silicon) desktop app: backend sidecar -> src-tauri/binaries -> `tauri build`.
# UNVERIFIED-BY-COMPILER for the final step: Rust is required and was not installed when this was written.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/Library/Python/3.9/bin:$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
TRIPLE="aarch64-apple-darwin"

missing=0
need() { # name, install command
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "MISSING: $1"; echo "  install: $2"; missing=1
  fi
}
need cargo "curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh   (then open a new shell or: source \"\$HOME/.cargo/env\")"
need uv "curl -LsSf https://astral.sh/uv/install.sh | sh   (or: python3 -m pip install --user uv)"
need ffmpeg "brew install ffmpeg   (the app uses the system ffmpeg/ffprobe; it is not bundled)"
need ffprobe "brew install ffmpeg"
need npm "install Node 20+ from https://nodejs.org"
[ "$(uname -sm)" = "Darwin arm64" ] || { echo "This script targets macOS Apple Silicon (got $(uname -sm))."; missing=1; }
[ "$missing" = 0 ] || exit 1
rustup target list --installed 2>/dev/null | grep -qx "$TRIPLE" || echo "note: host rust target is not $TRIPLE; run: rustup target add $TRIPLE"

bash scripts/build-backend-sidecar.sh

cd apps/desktop
[ -d node_modules ] || npm install
# The overlay config adds the sidecar to the bundle; the base config omits it so `tauri dev` needs no binary.
npm run tauri build -- --target "$TRIPLE" --config '{"bundle":{"externalBin":["binaries/lacs-backend"]}}'
echo "Bundle output: apps/desktop/src-tauri/target/$TRIPLE/release/bundle/{macos,dmg}"
