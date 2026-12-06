# Product Requirements (MVP — Phase 2)

| # | Requirement | Status |
|---|---|---|
| 1 | Create/edit/delete channels (name, description, audience, platforms, content pillars, visual style, notes) | Done |
| 2 | Create projects under a channel; settings persisted | Done |
| 3 | Add/reorder/edit/delete scenes | Done |
| 4 | Import images and audio (upload, ffprobe-validated) | Done |
| 5 | Scene duration, aspect ratio (9:16, 16:9, 1:1), resolution, fps, transition | Done |
| 6 | Subtitle text per scene | Done |
| 7 | Background music with volume | Done |
| 8 | Render to MP4 (H.264 + AAC) in background with progress, error display, cancel | Done |
| 9 | Download/locate exported MP4 | Done (download endpoint + path shown) |
| 10 | Reopen project without data loss | Done (SQLite) |
| 11 | Visual preview of final video | Not done — UI shows settings summary/timeline plan only |

Out of scope for the MVP: AI generation, TTS/STT, overlay track (V2) and sound-effects track (A3) rendering,
nonlinear editing, MCP, cloud providers.

Logical tracks: V1 images, V3 subtitles, A1 voice, A2 music are rendered. V2 overlays and A3 SFX are modeled as
planned only.
