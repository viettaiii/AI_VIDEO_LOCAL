# System Architecture (as implemented)

```
React UI (Vite; Tauri shell scaffolded)  --HTTP/JSON-->  FastAPI (127.0.0.1:8765)
                                                          ├─ api/            routers, pydantic schemas
                                                          ├─ application/    use cases: channels, projects(+scenes), assets, render
                                                          ├─ domain/         presets, timeline planner, ASS subtitle builder (pure)
                                                          ├─ infrastructure/ workspace (path safety), ffmpeg adapter, task runner
                                                          └─ models/         SQLAlchemy tables
SQLite (workspace/studio.db, Alembic)      Workspace files (workspace/projects/{id}/...)
```

- **Modular monolith** (ADR-001). Startup: create workspace dirs → `alembic upgrade head` → mark stale tasks FAILED → start app.
- **Background tasks:** `TaskRunner` (ThreadPoolExecutor, 1 worker). Render jobs write status/progress to the `render_tasks` table; the UI polls (1 s while active). Cancellation via a per-task `threading.Event` that terminates the FFmpeg process.
- **Rendering:** `application/render.py` builds a `RenderSpec` (domain timeline + export settings), the FFmpeg adapter builds one argument array, runs it without a shell, parses `-progress` output, writes to a temp file then atomically moves to `renders/{task_id}.mp4`. A watchdog kills FFmpeg if it emits no progress for 120 s.
- **Not implemented:** AI provider registry, MCP server, Tauri packaging/backend sidecar, V2/A3 tracks.
