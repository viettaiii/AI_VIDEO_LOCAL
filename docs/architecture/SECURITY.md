# Security (as implemented)

- Backend binds to 127.0.0.1; CORS allows only the dev/Tauri origins.
- No endpoint accepts filesystem paths. Media is uploaded, stored under a random name inside `workspace/projects/{uuid}/`, and referenced by DB id. Client file names are reduced to a base name and never used on disk.
- `Workspace.resolve` rejects absolute paths and `..` escapes (after symlink resolution); identifiers used in paths must be UUIDs. Deleting trees is restricted to inside the workspace.
- FFmpeg/FFprobe are invoked with argument lists, `shell=False`, with `--` before probed paths. User text only reaches FFmpeg through a generated ASS file (override braces neutralised).
- Upload validation: extension allowlist, size limit (`LACS_MAX_UPLOAD_MB`), ffprobe content checks; failed uploads are removed.
- Destructive actions: UI confirms; the API refuses deleting in-use assets, channels with projects, projects mid-render.
- No outbound network calls, no API keys, no telemetry. Logs go to `workspace/logs/backend.log` (no secrets are handled).
- Known gap: no authentication on the local API (any local process can call it); acceptable for the single-user dev setup, revisit before packaging.
