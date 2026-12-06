# ADR-001: Modular monolith

**Status:** accepted

**Context:** Single-user local desktop app; many future modules; small team; no need for independent scaling.

**Decision:** One FastAPI process with layered modules (api → application → domain → infrastructure). Background work
runs in an in-process thread worker behind a `TaskRunner` boundary. SQLite for persistence. No Redis/Celery.

**Consequences:** Simple to run and debug. Heavy AI models will run as separate processes/providers (adapters) rather than
inside FastAPI. If the task runner outgrows threads, swap the implementation behind the same interface.

# ADR-002: Upload-based media import, per-project assets

Frontend never sends filesystem paths. Files are uploaded over localhost HTTP, copied into the workspace under a
generated name, and validated with ffprobe. Assets belong to one project in the MVP; a shared library is planned.

# ADR-003: Single FFmpeg invocation per render with generated ASS subtitles

The slideshow is built as one `filter_complex` graph (scale/pad per scene, concat or xfade, audio delay + amix).
Subtitles are written to an ASS file by the app and burned in with the `subtitles` filter, so user text never enters the filter graph.
