# Local AI Content Studio

Local-first desktop studio for producing videos. **Working today:** create channels and projects, add scenes, import images/audio, set duration/aspect ratio/subtitles/music/transitions, render a real H.264/AAC MP4 with FFmpeg in the background, track progress, cancel, download. Everything else (AI generation, TTS/STT, advanced timeline, MCP) is **planned** — see `docs/product/ROADMAP.md`.

Stack: FastAPI + SQLAlchemy + Alembic + SQLite (Python 3.12, uv) · React + TypeScript + Vite + Tailwind · FFmpeg. Tauri 2 shell is scaffolded but unbuilt.

## Quick start (macOS)
```bash
npm run install:all
npm run dev        # open http://localhost:1420
npm test           # full quality gate
```
See `docs/development/DEVELOPMENT_SETUP.md` (FFmpeg/uv notes) and `CLAUDE.md` (engineering rules).

## First video
1. **Channels → New channel** (e.g. "ỦA, HAY!").  2. **Projects → New project**, pick channel + aspect ratio.
3. In the editor: **Import** images/audio, **Add scene**, choose image/voice, set duration (or **Match** to voice), type subtitles.
4. Adjust **Render settings**, click **Render MP4**, watch progress, then **Download MP4** (also stored in `workspace/projects/<id>/renders/`).
