# API Design

Base: `http://127.0.0.1:8765/api`. JSON; errors: `{"error": code, "message": text}` (validation errors from FastAPI use `detail`). OpenAPI at `/openapi.json`, docs at `/docs`.

| Method & path | Notes |
|---|---|
| GET /health | status, db, ffmpeg/ffprobe availability |
| GET /system | workspace root, disk usage, tool versions |
| GET /settings, PUT /settings/{key} | whitelisted keys: default_aspect_ratio, default_fps |
| GET/POST /channels, GET/PATCH/DELETE /channels/{id} | delete refused (409) if projects exist |
| GET/POST /projects, GET/PATCH/DELETE /projects/{id} | GET returns scenes + assets; delete refused while rendering |
| POST /projects/{id}/scenes, PATCH/DELETE .../scenes/{sid} | PATCH `position` reorders; `subtitle_text` upserts the subtitle |
| GET/POST /projects/{id}/assets, GET .../{aid}/content, DELETE .../{aid} | POST is multipart upload; delete refused (409) if in use |
| POST /projects/{id}/render | 202 + task; 409 if one is already active; 422 on missing/corrupt media; 500 `media_tool_error` if FFmpeg is missing |
| GET /tasks[?project_id=], GET /tasks/{id}, POST /tasks/{id}/cancel, GET /tasks/{id}/download | polling model |

Status codes: 404 not found, 409 conflict, 422 validation, 400 unsafe path.
