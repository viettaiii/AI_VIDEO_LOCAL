# Database Design

SQLite via SQLAlchemy 2; schema managed by Alembic (`apps/backend/alembic/versions/0001_initial_schema.py`).
IDs are UUID4 strings. Timestamps are timezone-aware UTC (`UTCDateTime` type: stored naive UTC, returned aware). Foreign keys and WAL are enabled per connection.

| Table | Purpose / notes |
|---|---|
| channels | name (unique), description, audience, platforms (JSON), content_pillars (JSON), visual_style, publishing_settings, notes |
| projects | channel_id FK (indexed), export settings (aspect_ratio, width, height, fps, image_fit, transition, transition_duration, subtitles_enabled), music_asset_id (plain column, no FK, to avoid an FK cycle; validated in service), music_volume |
| media_assets | project_id FK (cascade), kind image/audio, original_name, stored_name, relative_path (workspace-relative), size, duration, width, height |
| scenes | project_id FK (cascade), position (index with project_id), title, duration_seconds, image_asset_id / voice_asset_id (FK, SET NULL) |
| subtitles | scene_id FK (cascade), text, start_ms, end_ms (null = scene end). UI edits one subtitle per scene; model allows several |
| render_tasks | task_type, project_id, status, progress, current_step, message, error, output_relative_path, settings_snapshot (JSON), created/started/completed_at |
| app_settings | key/value (default_aspect_ratio, default_fps) |

Binary media is never stored in SQLite. Deleting a project cascades rows and removes its workspace folder.
Project-scoped assets only; a shared library is planned.
