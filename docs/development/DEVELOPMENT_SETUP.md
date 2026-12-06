# Development Setup (macOS, Apple Silicon)

Prerequisites: FFmpeg + FFprobe with libx264, aac, libass (`brew install ffmpeg` or a static build), Node 20+, **uv** (manages Python 3.12).

uv install note: `brew install uv` may compile Rust from source on unsupported macOS versions (it did here and stalled). Prefer
`curl -LsSf https://astral.sh/uv/install.sh | sh` or `python3 -m pip install --user uv` (then add `~/Library/Python/3.9/bin` to PATH). `uv` then downloads Python 3.12 automatically.

```bash
npm run install:all     # uv sync (backend) + npm install (desktop)
npm run dev             # backend :8765 + web UI http://localhost:1420
npm run dev:backend     # backend only
npm run dev:desktop     # UI only
npm test                # all checks (ruff, pytest, tsc, eslint, vitest, vite build)
```

## Desktop app (Tauri) — UNVERIFIED-BY-COMPILER

Status: the backend sidecar is built and verified (frozen binary starts, runs migrations, answers `/api/health`, exits on stdin close / parent death). The Rust shell (`apps/desktop/src-tauri/src/lib.rs`) has **never been compiled** because Rust is not installed here.

One-time setup (run yourself; it is not automated): `curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh`, then open a new shell.

- **Dev** (`npm run dev:tauri`, debug build): the shell spawns nothing; start the backend with `npm run dev:backend` (port 8765). Workspace stays `<repo>/workspace`.
- **Production** (`bash scripts/build-desktop.sh`): builds the backend with PyInstaller (`scripts/build-backend-sidecar.sh`, PyPI download via `uv run --with pyinstaller`), copies it to `src-tauri/binaries/lacs-backend-aarch64-apple-darwin`, then runs `tauri build` (app + dmg). The app launches the sidecar itself, no terminal needed; the sidecar binds `127.0.0.1` on a free port and prints `LACS_READY port=N`; the shell injects `window.__LACS_API_URL__`. User data (db, media, logs) lives in the Tauri app data dir (`~/Library/Application Support/studio.local.aicontent`), passed as `LACS_WORKSPACE_ROOT`.
- **Sidecar contract** (`app/desktop.py`): `LACS_MODE=production` (implied when frozen) requires an explicit absolute `LACS_WORKSPACE_ROOT`; `LACS_PORT=0`; `LACS_PARENT_PID` and `LACS_WATCH_STDIN=1` make it exit when the shell dies; SIGTERM shuts down gracefully and terminates ffmpeg children. First launch of the single-file binary took about 10 s (self-extraction + migrations), later launches are similar.
- **FFmpeg is not bundled.** The backend resolves `ffmpeg`/`ffprobe` from `LACS_FFMPEG_PATH`/`LACS_FFPROBE_PATH`, then PATH, then next to the sidecar, then `/opt/homebrew/bin`, `/usr/local/bin` (Finder-launched apps have a minimal PATH). So `brew install ffmpeg` is required on the user's machine. To bundle, add a static build (with libx264, aac, libass) as `binaries/ffmpeg-<triple>` / `ffprobe-<triple>` and list both in `externalBin`; mind FFmpeg licensing.
- Icons are placeholders (`npx tauri icon <png>` works without Rust). The app is unsigned/not notarized.
- Regenerate nothing under `src-tauri/gen` by hand (git-ignored).

Configuration: environment variables prefixed `LACS_` (see `.env.example`). Default workspace: `<repo>/workspace` (database `studio.db`, media, logs).
Migrations run automatically at backend start; manual: `cd apps/backend && uv run alembic upgrade head` (needs a `sqlalchemy.url`; the app sets it programmatically).
