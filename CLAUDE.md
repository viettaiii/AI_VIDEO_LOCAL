# CLAUDE.md — Local AI Content Studio

## Product vision
Local-first, AI-assisted desktop app for producing videos. General-purpose: channel-specific identity
(e.g. the first channel "ỦA, HAY!") is **data** (stored in the DB / docs), never hardcoded in core code.
Currently implemented: image-based video production (channels → projects → scenes → assets → FFmpeg render).
Everything else in `docs/product/ROADMAP.md` is **planned**, not built.

## Technology stack (actual choices)
- Desktop: Tauri 2 shell (written but never compiled — Rust not installed on dev machine; spawns a PyInstaller backend sidecar in release builds) + React + TypeScript + Vite.
- UI: Tailwind CSS 4, shadcn-style components (hand-written in `src/components/ui`), lucide-react, React Router,
  TanStack Query, Zustand, React Hook Form + Zod.
- Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, SQLite. Package manager: **uv**.
- Media: FFmpeg / FFprobe via `subprocess` with argument arrays (never a shell).
- Tests: pytest, Vitest + React Testing Library.
- Frontend package manager: **npm**.

## Architecture rules
- Modular monolith. Layers: `api` (routers/schemas) → `application` (use-case services) → `domain` (pure logic) →
  `infrastructure` (workspace, ffmpeg, task runner) ; `models` = SQLAlchemy tables.
- Routers contain no business logic. Domain code has no I/O.
- Future MCP server must call the local HTTP API; no duplicated business logic.
- AI providers go behind adapters (not implemented yet). No AI models inside FastAPI.
- Rendering runs in a background worker, never in a request handler.
- DB is source of truth for records; workspace holds media files. No blobs in SQLite.

## Coding standards
- Python: ruff-clean, type hints, 3.12 syntax. TypeScript: strict, no `any`.
- Timestamps are timezone-aware UTC; IDs are UUID4 strings.
- Small, focused modules; no speculative abstractions.

## Security rules
- Never shell out with user input; `subprocess` with list args only, `shell=False`.
- All file paths go through `infrastructure/workspace.py` (resolve + must stay inside workspace root).
- The frontend never sends filesystem paths; media arrives as uploads and is validated with ffprobe.
- Bind backend to 127.0.0.1. Never log secrets. Destructive actions need explicit confirmation (UI) and are refused if the asset is in use.
- No network calls to external AI services, no API keys, no auto-installed models.

## Testing requirements
- Every feature ships with tests. Run before declaring done:
  `cd apps/backend && uv run pytest && uv run ruff check .` and
  `cd apps/desktop && npm run typecheck && npm run lint && npm test && npm run build`.
- Never claim tests passed unless they were run. Never simulate a successful render; if FFmpeg is missing, fail clearly.

## Documentation requirements
- Docs describe what exists. Mark unbuilt features "planned". Significant decisions → ADR in `docs/decisions/`.

## Implementation workflow
Vertical slices: UI + API + DB + validation + error handling + tests together. Small increments, verify each.

## Rules against unnecessary rewrites
Inspect before editing. Do not rewrite unrelated modules, rename for taste, or overwrite user files/data.
