# Testing Strategy
- **Backend (pytest, `apps/backend/tests`)**: API/CRUD, persistence, validation, path safety, asset import, domain timeline/ASS, FFmpeg argument building, and real end-to-end renders (generate media with ffmpeg → upload → render → ffprobe the MP4), failure, cancellation, missing FFmpeg. FFmpeg-dependent tests are skipped (visibly) only if the tools are absent.
- **Frontend (Vitest + RTL, `apps/desktop/src/test`)**: against a fake `fetch` backend: startup, navigation, form validation, channel/project creation, scene editing, settings validation, render task states.
- Quality gate: `npm test` at repo root. Not yet covered: Playwright browser E2E, Tauri shell, restart-persistence automated test (verified manually; DB is a file).
